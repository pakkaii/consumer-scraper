"""The key check must never print the key, never crash with a traceback, and exit 0/1/2 as documented.

Every network call is replaced with a fake, so these tests send nothing.
"""

import pytest
import requests

from tone_signal import check_gateway, settings

FAKE_KEY = "vck_TESTONLY_not_a_real_key_123"
MODEL = "typesafe-ai/jev-1.14.0"


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=""):
        self.status_code = status_code
        self._body = body
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


def catalogue(eligibility=None, price="0.000000042"):
    entry = {"id": MODEL, "context_window": 32000, "pricing": {"input": price, "output": "0"}}
    if eligibility:
        entry["model_eligibility"] = eligibility
    return {"data": [entry]}


def fake_gateway(credits=None, eligibility=None, price="0.000000042"):
    """Build a stand-in for requests.get that answers the three lookups."""
    credits = credits or FakeResponse(200, {"balance": "5.00", "total_used": "0", "token_pass": None})
    calls = []

    def fake_get(url, headers=None, params=None, timeout=None):
        calls.append((url, bool(headers), params))
        if url.endswith("/credits"):
            return credits
        if params:
            return FakeResponse(200, catalogue(eligibility or {"status": "eligible"}, price))
        return FakeResponse(200, catalogue(price=price))

    fake_get.calls = calls
    return fake_get


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """No real key, no real .env, no real Windows registry lookups."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("AI_GATEWAY_API_KEY", FAKE_KEY)
    monkeypatch.setattr(settings, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(check_gateway, "anthropic_key_locations", lambda: [])


def test_all_good_returns_0_and_never_prints_the_key(monkeypatch, capsys):
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway())
    assert check_gateway.main([]) == 0
    output = capsys.readouterr().out
    assert "All checks passed" in output
    assert FAKE_KEY not in output


def test_missing_key_returns_2(monkeypatch, capsys):
    monkeypatch.delenv("AI_GATEWAY_API_KEY")
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway())
    assert check_gateway.main([]) == 2
    assert "AI_GATEWAY_API_KEY is not set" in capsys.readouterr().out


def test_no_network_gives_a_plain_message_and_returns_2(monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise requests.ConnectionError(f"failed with header Bearer {FAKE_KEY}")

    monkeypatch.setattr(check_gateway.requests, "get", offline)
    assert check_gateway.main([]) == 2
    output = capsys.readouterr().out
    assert "could not reach" in output
    assert FAKE_KEY not in output


def test_key_with_a_line_break_is_rejected_before_any_request(monkeypatch, capsys):
    monkeypatch.setenv("AI_GATEWAY_API_KEY", FAKE_KEY + "\nextra")
    gateway = fake_gateway()
    monkeypatch.setattr(check_gateway.requests, "get", gateway)
    assert check_gateway.main([]) == 2
    output = capsys.readouterr().out
    assert "line break" in output
    assert FAKE_KEY not in output
    assert not any(used_key for _, used_key, _ in gateway.calls)


def test_rejected_key_returns_1_and_skips_the_availability_lookup(monkeypatch, capsys):
    rejected = FakeResponse(401, {"error": {"message": f"bad key {FAKE_KEY}", "type": "authentication_error"}})
    gateway = fake_gateway(credits=rejected)
    monkeypatch.setattr(check_gateway.requests, "get", gateway)
    assert check_gateway.main([]) == 1
    output = capsys.readouterr().out
    assert "rejected the key" in output
    assert "skipped" in output
    assert FAKE_KEY not in output
    assert len(gateway.calls) == 2  # catalogue and credits only


def test_error_messages_have_the_key_blanked_out(monkeypatch, capsys):
    echo = FakeResponse(500, {"error": {"message": f"upstream saw Bearer {FAKE_KEY}", "type": "server_error"}})
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway(credits=echo))
    assert check_gateway.main([]) == 1
    output = capsys.readouterr().out
    assert "[key hidden]" in output
    assert FAKE_KEY not in output


def test_price_change_fails_step_1_but_still_runs_steps_2_and_3(monkeypatch, capsys):
    gateway = fake_gateway(price="0.00001")
    monkeypatch.setattr(check_gateway.requests, "get", gateway)
    assert check_gateway.main([]) == 1
    output = capsys.readouterr().out
    assert "live price is $10 in" in output  # not "$1E+1"
    assert "key accepted" in output
    assert len(gateway.calls) == 3


def test_zero_balance_fails(monkeypatch, capsys):
    empty = FakeResponse(200, {"balance": "0", "total_used": "0"})
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway(credits=empty))
    assert check_gateway.main([]) == 1
    assert "balance is zero" in capsys.readouterr().out


def test_ineligible_model_fails(monkeypatch, capsys):
    blocked = {"status": "ineligible", "category": "plan", "reason": "needs purchased credits"}
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway(eligibility=blocked))
    assert check_gateway.main([]) == 1
    assert "needs purchased credits" in capsys.readouterr().out


def test_a_reply_that_is_not_json_returns_2_without_a_traceback(monkeypatch, capsys):
    monkeypatch.setattr(
        check_gateway.requests, "get", lambda *a, **k: FakeResponse(200, None, "<html>Wi-Fi sign-in</html>")
    )
    assert check_gateway.main([]) == 2
    assert "unexpected reply" in capsys.readouterr().out


def test_public_only_message_and_exit_code_agree_when_an_anthropic_key_is_set(monkeypatch, capsys):
    monkeypatch.setattr(check_gateway, "anthropic_key_locations", lambda: ["the current process environment"])
    monkeypatch.setattr(check_gateway.requests, "get", fake_gateway())
    assert check_gateway.main(["--public-only"]) == 1
    output = capsys.readouterr().out
    assert "FAILED" in output
    assert "Public check passed" not in output


def test_env_file_variations(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "export AI_GATEWAY_API_KEY=abc # my key\nQUOTED='q v' # note\nSET PLAIN = value\n", encoding="utf-8"
    )
    assert settings.read_env_file(env) == {"AI_GATEWAY_API_KEY": "abc", "QUOTED": "q v", "PLAIN": "value"}


def test_env_file_saved_as_utf16_is_still_read(tmp_path):
    env = tmp_path / ".env"
    env.write_text("AI_GATEWAY_API_KEY=abc\n", encoding="utf-16")
    assert settings.read_env_file(env) == {"AI_GATEWAY_API_KEY": "abc"}


def test_broken_config_gives_setup_error(tmp_path):
    bad = tmp_path / "config.toml"
    bad.write_text("[jev\nmodel = 1", encoding="utf-8")
    with pytest.raises(settings.SetupError):
        settings.load_config(bad)
