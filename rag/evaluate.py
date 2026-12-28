"""How good is the search? Run after changing search.py or chunking.py.   python rag/evaluate.py 216"""
import re
import sys
from pathlib import Path

from search import database, search

code = sys.argv[1]


def report(name, positions):
    """Print hit@1, hit@5, hit@10 and MRR. A position is where the first correct chunk came, or None if it was not found."""
    hits = [sum(position is not None and position <= k for position in positions) / len(positions) for k in (1, 5, 10)]
    mrr = sum(1 / position for position in positions if position) / len(positions)
    print(f"{name:20} {len(positions):4} questions  hit@1 {hits[0]:.0%}  hit@5 {hits[1]:.0%}  hit@10 {hits[2]:.0%}  MRR {mrr:.2f}")


def first_correct(question, collection, is_correct):
    chunks = search(question, code, collection)
    return next((place for place, chunk in enumerate(chunks, 1) if is_correct(chunk)), None)


#Questions a student might say, where we know which section has the answer
positions = {"textbook": [], "past_paper": []}
for line in (Path(__file__).parent / "test_questions.txt").read_text().splitlines():
    if line.startswith("#"):
        continue
    collection, lesson, *patterns, question = line.split("|")
    if collection == "none":
        continue
    pattern = re.compile("|".join(patterns), re.I | re.S)
    if collection == "textbook":  # the heading is the second line of a passage
        is_correct = lambda chunk: str(chunk["lesson"]) == lesson and pattern.search(chunk["text"].split("\n")[1])
    else:
        is_correct = lambda chunk: pattern.search(chunk["text"])
    positions[collection].append(first_correct(question, collection, is_correct))

for collection, found in positions.items():
    report(collection, found)

#Worksheet questions, where we only know the lesson
worksheets = database.execute(
    "SELECT text, lesson FROM chunks JOIN documents ON documents.id = chunks.document_id "
    "WHERE subject_code = ? AND title LIKE '%worksheet'", (code,)
).fetchall()
report("worksheets (lesson)", [first_correct(text, "textbook", lambda chunk: chunk["lesson"] == lesson) for text, lesson in worksheets])
