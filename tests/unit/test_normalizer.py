import pytest
from soc_copilot.ingestor.normalizer import normalize
from soc_copilot.ingestor.models import Alert


def test_normalize_json_alert():
    data = {"title": "Brute Force", "severity": "high", "source_ip": "192.168.1.100"}
    alert = normalize(data, source="webhook")
    assert isinstance(alert, Alert)
    assert alert.title == "Brute Force"
    assert alert.severity == "high"
    assert alert.source == "webhook"
    assert alert.fields.get("source_ip") == "192.168.1.100"


def test_normalize_text_wrapper():
    alert = normalize({"text": "Suspicious login from 10.0.0.99"}, source="manual")
    assert alert.title == "Suspicious login from 10.0.0.99"
    assert alert.severity == "unknown"
    assert "10.0.0.99" in alert.raw


def test_normalize_free_text_string():
    alert = normalize("Failed password for root\nFrom: 192.168.1.100\nAttempts: 50")
    assert alert.title == "Failed password for root"
    assert alert.severity == "unknown"


def test_normalize_unknown_severity():
    alert = normalize({"title": "Alert", "severity": "notice"})
    assert alert.severity == "unknown"


def test_normalize_missing_title_uses_fallback():
    alert = normalize({"event_type": "login_failure", "user": "root"})
    assert alert.title == "Unknown Alert"


def test_normalize_each_call_produces_unique_id():
    a1 = normalize({"title": "A"})
    a2 = normalize({"title": "A"})
    assert a1.id != a2.id


def test_normalize_wazuh_style():
    data = {
        "rule": {"description": "SSH brute force", "level": 10},
        "agent": {"name": "web-01"},
        "data": {"srcip": "192.168.1.100"},
    }
    alert = normalize(data, source="wazuh")
    assert isinstance(alert, Alert)
    assert alert.source == "wazuh"
    assert alert.title == "Unknown Alert"
    assert alert.severity == "high"
    assert alert.fields.get("rule.description") == "SSH brute force"


def test_normalize_empty_string():
    alert = normalize("")
    assert alert.title == "Unknown Alert"
    assert alert.severity == "unknown"


def test_normalize_title_truncated_at_200():
    long_title = "A" * 250
    alert = normalize({"title": long_title})
    assert len(alert.title) == 200
