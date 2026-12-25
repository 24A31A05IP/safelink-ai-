import sys; sys.path.insert(0,"backend")
import pytest
from url_analyzer import validate, analyze
from risk_engine import score

@pytest.mark.parametrize("u",["http://127.0.0.1","http://169.254.169.254/","ftp://a.com","bad url"])
def test_blocked(u):
    with pytest.raises(ValueError): validate(u)

def test_simulated_phish():  # string analysis only, never visited
    assert score(analyze("http://paypal-login.example.test/verify"))[0] >= 30

def test_plain(): assert score(analyze("https://example.com"))[0] == 0
