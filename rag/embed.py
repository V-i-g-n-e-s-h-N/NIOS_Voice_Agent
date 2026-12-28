""" Embedding for retrieval """

import numpy as np
from fastembed import TextEmbedding

from database import open_database

MODEL = "BAAI/bge-small-en-v1.5"
#Small enough to not require a GPU

def embed_new_chunks(database):
    model = TextEmbedding(MODEL, cache_dir="data/models")
    new_chunks = database.execute(
        "SELECT id, text || char(10) || coalesce(answer, '') FROM chunks WHERE embedding ISNULL"
    ).fetchall()
    texts = [text for chunk_id, text in new_chunks]
    embeddings = model.passage_embed(texts, batch_size=16)

    with database:
        for (chunk_id, text), embedding in zip(new_chunks, embeddings):
            #Update embeddings for all the chunks
            database.execute("UPDATE chunks SET embedding = ? WHERE id = ?", (embedding.astype(np.float32).tobytes(), chunk_id))
        #Update the keywords once, after all the embeddings are saved
        database.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunk_words USING fts5(text, tokenize='porter')")
        database.execute("DELETE FROM chunk_words")
        database.execute("INSERT INTO chunk_words (rowid, text) SELECT id, text || char(10) || coalesce(answer, '') FROM chunks")
    print(f"Embedded {len(new_chunks)} new chunks")


if __name__ == "__main__":
    embed_new_chunks(open_database())
