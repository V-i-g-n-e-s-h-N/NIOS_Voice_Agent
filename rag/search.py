import re
import numpy as np
from fastembed import TextEmbedding
from database import open_database
from embed import MODEL


#Stopword list manually made
COMMON_WORDS = set("a an and any are as at be by can do does explain five for four from give how if in is it list name of on or "
                   "that the these this three to two what when which who why will with write you your".split())
#Tuned using evaluate.py. Meaning finds the right section more often than keywords, so its points count twice
FROM_MEANING = 30
FROM_KEYWORDS = 30
MEANING_WEIGHT = 2
RANK_CONSTANT = 10

database = open_database()
model = TextEmbedding(MODEL, cache_dir="data/models")


def meaning_ranking(question, chunk_ids, embeddings):
    """Choose the top 30 chunks of text that are similar to the question"""
    question_embedding = next(iter(model.query_embed(question)))
    similarity = embeddings @ question_embedding
    return [chunk_ids[i] for i in np.argsort(-similarity)[:FROM_MEANING]]


def keyword_ranking(question, subject_code, collection):
    """Choose the top 30 chunks of text that are similar to the question in keywords"""
    words = [word for word in re.findall(r"[a-z]+", question.lower()) if word not in COMMON_WORDS]
    if not words:
        return []
    rows = database.execute(
        "SELECT chunks.id FROM chunk_words JOIN chunks ON chunks.id = chunk_words.rowid "
        "JOIN documents ON documents.id = chunks.document_id "
        "WHERE chunk_words MATCH ? AND subject_code = ? AND collection = ? ORDER BY chunk_words.rank LIMIT ?",
        (" OR ".join(words), subject_code, collection, FROM_KEYWORDS),
    )
    return [chunk_id for (chunk_id,) in rows]


def search(question, subject_code, collection, how_many=10):
    """Consider meaning and keywords together and find the top n chunks"""
    rows = database.execute(
        "SELECT chunks.id, embedding, documents.title, lesson, page, question_number, marks, text, answer "
        "FROM chunks JOIN documents ON documents.id = chunks.document_id WHERE subject_code = ? AND collection = ?",
        (subject_code, collection),
    ).fetchall()
    chunk_ids = [row[0] for row in rows]
    embeddings = np.array([np.frombuffer(row[1], dtype=np.float32) for row in rows])

    #Add up the points from both rankings. A chunk near the top of both lists wins
    points = {}
    for ranking, weight in (
        (meaning_ranking(question, chunk_ids, embeddings), MEANING_WEIGHT),
        (keyword_ranking(question, subject_code, collection), 1),
    ):
        for place, chunk_id in enumerate(ranking):
            points[chunk_id] = points.get(chunk_id, 0) + weight / (RANK_CONSTANT + place)
    best = sorted(points, key=points.get, reverse=True)[:how_many]

    keys = ("title", "lesson", "page", "question_number", "marks", "text", "answer")
    chunk_of = {row[0]: dict(zip(keys, row[2:])) for row in rows}
    return [chunk_of[chunk_id] for chunk_id in best]
