"""Remember the conversation after it stops, so that the next session can continue from there.

Only the spoken words are saved, as text. No audio is saved. To forget everything, delete data/conversation.json
"""
import json
from pathlib import Path

MEMORY_FILE = Path("data/conversation.json")
#The oldest lines are removed after this. One token is about 4 letters
MAX_TOKENS = 30000


def load_conversation():
    """Everything said in the past sessions: [{"speaker": "Student", "text": "..."}, ...]"""
    if not MEMORY_FILE.exists():
        return []
    return json.loads(MEMORY_FILE.read_text())


def save_line(conversation, speaker, text):
    """Add one line to the conversation and save it immediately, so nothing is lost if the session stops suddenly"""
    conversation.append({"speaker": speaker, "text": text})
    #Remove the oldest lines until it fits
    while sum(len(line["text"]) for line in conversation) / 4 > MAX_TOKENS:
        conversation.pop(0)
    #Write to a new file and then replace the old one, so that the memory is never half written
    unfinished = MEMORY_FILE.with_suffix(".part")
    unfinished.write_text(json.dumps(conversation, indent=1, ensure_ascii=False))
    unfinished.replace(MEMORY_FILE)


def first_message(conversation):
    """What to tell Gemini when a session starts"""
    if not conversation:
        return "Greet me in one short sentence."
    past = "\n".join(f"{line['speaker']}: {line['text']}" for line in conversation)
    return (
        f"This is our conversation from earlier sessions:\n{past}\n\n"
        "Remember it and continue from there. Still search before you answer any new question. "
        "Now welcome me back in one short sentence, and mention the last topic."
    )
