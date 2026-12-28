"""Ask a local GGUF model questions in a Taipy web app.

With llmware installed, run:
    pip install taipy-gui
    python solutions/ui/taipy_chatbot.py

Open the URL printed in the terminal. The first question downloads the model.
Each question is independent. The transcript is kept in the browser session.
"""

from functools import lru_cache
from threading import Lock

question = ""
history = ""
model_lock = Lock()

page = """
# Chat with Phi-3

<|{history}|text|>

<|{question}|input|label=Ask a question|>
<|Send|button|on_action=send|>
"""


@lru_cache(maxsize=1)
def load_model():
    from llmware.models import ModelCatalog

    return ModelCatalog().load_model("phi-3-gguf", max_output=450)


def send(state):
    prompt = state.question.strip()
    if not prompt:
        return

    # The shared model stores intermediate generation state.
    with model_lock:
        answer = load_model().inference(prompt)["llm_response"]

    exchange = f"You: {prompt}\nAssistant: {answer}"
    state.history = f"{state.history}\n\n{exchange}" if state.history else exchange
    state.question = ""


if __name__ == "__main__":
    from taipy.gui import Gui

    Gui(page=page).run()
