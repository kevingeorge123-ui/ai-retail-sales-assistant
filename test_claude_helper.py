"""Tests for the Claude helper. A fake client is used, so no real API call is made."""

from types import SimpleNamespace

import pytest

from src.claude_helper import ClaudeError, answer_question, generate_report, validate_question


class FakeClient:
    """Pretends to be anthropic.Anthropic() and records what it was asked."""

    def __init__(self, text="Fake answer", stop_reason="end_turn"):
        self.calls = []
        self._text = text
        self._stop_reason = stop_reason
        self.messages = self  # so that client.messages.create(...) works

    def create(self, **kwargs):
        self.calls.append(kwargs)
        blocks = [SimpleNamespace(type="thinking")]  # a non-text block that must be ignored
        if self._text:
            blocks.append(SimpleNamespace(type="text", text=self._text))
        return SimpleNamespace(content=blocks, stop_reason=self._stop_reason)


# ---------------------------------------------------------------- validate_question
@pytest.mark.parametrize("bad_question", [None, "", "   \n"])
def test_validate_question_rejects_empty(bad_question):
    with pytest.raises(ValueError, match="type a question"):
        validate_question(bad_question)


def test_validate_question_rejects_very_long_questions():
    with pytest.raises(ValueError, match="too long"):
        validate_question("x" * 501)


def test_validate_question_strips_spaces():
    assert validate_question("  Which category is best?  ") == "Which category is best?"


# ---------------------------------------------------------------- answer_question
def test_answer_question_sends_summary_and_question():
    client = FakeClient("Electronics is best.")
    answer = answer_question("key", "Which category is best?", "Total sales: $100", model="test-model", client=client)

    assert answer == "Electronics is best."
    sent = client.calls[0]
    assert sent["model"] == "test-model"
    assert "Total sales: $100" in sent["messages"][0]["content"]
    assert "Which category is best?" in sent["messages"][0]["content"]


def test_answer_question_needs_an_api_key():
    with pytest.raises(ClaudeError, match="No API key"):
        answer_question("", "Hello?", "summary", client=FakeClient())


def test_answer_question_rejects_empty_question_before_calling_the_api():
    client = FakeClient()
    with pytest.raises(ValueError):
        answer_question("key", "   ", "summary", client=client)
    assert client.calls == []  # no money spent


def test_empty_reply_becomes_a_friendly_error():
    with pytest.raises(ClaudeError, match="empty answer"):
        answer_question("key", "Hello?", "summary", client=FakeClient(text=""))


def test_cut_off_reply_gets_a_note():
    answer = answer_question("key", "Hello?", "summary", client=FakeClient("Partial", stop_reason="max_tokens"))
    assert answer.startswith("Partial")
    assert "cut off" in answer


# ---------------------------------------------------------------- generate_report
def test_generate_report_asks_for_all_sections():
    client = FakeClient("# Report")
    assert generate_report("key", "Total sales: $100", client=client) == "# Report"
    prompt = client.calls[0]["messages"][0]["content"]
    for heading in ("Executive summary", "Key findings", "Recommendations", "Limitations"):
        assert heading in prompt
