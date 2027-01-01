from types import SimpleNamespace

import pytest

from llmware.configs import LLMWareConfig
from llmware.prompts import Prompt


@pytest.fixture
def saved_prompt(tmp_path, monkeypatch):
    monkeypatch.setitem(LLMWareConfig._base_fp, "home_path", str(tmp_path))
    prompt = Prompt()
    prompt.register_llm_inference({"prompt": "first", "llm_response": "one"})
    prompt.save_state()
    return prompt


def test_resume_restores_history_and_last_interaction(saved_prompt):
    resumed = Prompt(prompt_id=saved_prompt.prompt_id, tokenizer=SimpleNamespace(encode=str.split))

    assert resumed.interaction_history == saved_prompt.interaction_history
    assert resumed.dialog_tracker == saved_prompt.dialog_tracker
    assert "first\none" in resumed.add_source_last_interaction_step()["text_batch"][0]


def test_save_after_resume_preserves_previous_turns(saved_prompt):
    resumed = Prompt(prompt_id=saved_prompt.prompt_id)
    resumed.register_llm_inference({"prompt": "second", "llm_response": "two"})
    resumed.save_state()

    history = resumed.lookup_by_prompt_id(saved_prompt.prompt_id)
    assert [entry["prompt"] for entry in history] == ["first", "second"]


@pytest.mark.parametrize("clear_current_state", [True, False])
def test_load_state_keeps_dialog_in_sync(saved_prompt, clear_current_state):
    prompt = Prompt()
    prompt.register_llm_inference({"prompt": "other", "llm_response": "reply"})

    prompt.load_state(saved_prompt.prompt_id, clear_current_state=clear_current_state)

    expected = [{"user": "first", "bot": "one"}]
    if not clear_current_state:
        expected.insert(0, {"user": "other", "bot": "reply"})
    assert prompt.dialog_tracker == expected
    assert [entry["prompt"] for entry in prompt.interaction_history] == [turn["user"] for turn in expected]
