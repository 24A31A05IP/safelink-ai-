import sys; sys.path.insert(0,"backend")
import pytest
import json
from unittest.mock import Mock
from url_analyzer import validate, analyze
from risk_engine import score
import services

@pytest.mark.parametrize("u",["http://127.0.0.1","http://169.254.169.254/","ftp://a.com","bad url"])
def test_blocked(u):
    with pytest.raises(ValueError): validate(u)

def test_simulated_phish():  # string analysis only, never visited
    assert score(analyze("http://paypal-login.example.test/verify"))[0] >= 30

def test_plain(): assert score(analyze("https://example.com"))[0] == 0

def test_unavailable_optional_checks_do_not_override_clean_result():
    checks = analyze("https://example.com") + [
        {"name":"VirusTotal reputation","status":"unknown","points":0,"detail":"No API key configured"},
        {"name":"Sandbox","status":"unknown","points":0,"detail":"Sandbox unavailable"},
    ]
    assert score(checks) == (0, "Low")

def test_sandbox_falls_back_to_host_browser(monkeypatch):
    docker_error = FileNotFoundError("docker")
    browser_result = {"redirects":[],"popups":0,"downloads":[],"blocked":[],"password_fields":0,
                      "cross_form":False,"final_url":"https://example.com"}
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[0] == "docker":
            raise docker_error
        return Mock(stdout=json.dumps(browser_result), stderr="")

    monkeypatch.setattr(services.subprocess, "run", run)
    result = services.sandbox("https://example.com")

    assert result["sandbox_mode"] == "host-browser-fallback"
    assert calls[0][0] == "docker"
    assert calls[1][1].endswith("sandbox\\monitor.py") or calls[1][1].endswith("sandbox/monitor.py")
