import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    code   TEXT PRIMARY KEY,
    name   TEXT NOT NULL,
    class  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY,
    subject_code  TEXT NOT NULL REFERENCES subjects(code),
    collection    TEXT NOT NULL CHECK (collection IN ('textbook', 'past_paper', 'practice')),
    language      TEXT NOT NULL,
    title         TEXT NOT NULL,
    exam_date     TEXT,
    url           TEXT NOT NULL,
    file_hash     TEXT,
    UNIQUE (subject_code, language, url)
);

CREATE TABLE IF NOT EXISTS chunks (
    id               INTEGER PRIMARY KEY,
    document_id      INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    lesson           INTEGER,
    page             INTEGER,
    question_number  TEXT,
    marks            INTEGER,
    text             TEXT NOT NULL,
    answer           TEXT,
    embedding        BLOB
);
"""


def open_database(path="data/nios.db"):
    database = sqlite3.connect(path)
    database.execute("PRAGMA foreign_keys = ON")
    database.executescript(SCHEMA)
    return database