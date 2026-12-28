from types import SimpleNamespace
from unittest.mock import Mock

from solutions.ui import taipy_chatbot


def test_send_ignores_blank_question(monkeypatch):
    model = Mock()
    monkeypatch.setattr(taipy_chatbot, "load_model", model)
    state = SimpleNamespace(question="  ", history="")

    taipy_chatbot.send(state)

    model.assert_not_called()
    assert state.history == ""


def test_send_appends_answer_and_clears_input(monkeypatch):
    model = Mock()
    model.inference.return_value = {"llm_response": "Paris"}
    monkeypatch.setattr(taipy_chatbot, "load_model", lambda: model)
    state = SimpleNamespace(question=" Capital of France? ", history="Earlier exchange")

    taipy_chatbot.send(state)

    model.inference.assert_called_once_with("Capital of France?")
    assert state.history == "Earlier exchange\n\nYou: Capital of France?\nAssistant: Paris"
    assert state.question == ""
