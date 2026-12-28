"""Download a subject's NIOS files and fill data/nios.db.
Run from the project root:  python rag/ingest.py 216 for Home Science (216)
"""

import hashlib
import re
import subprocess
import sys
from pathlib import Path
import httpx
from chunking import numbered_questions, paper_questions, textbook_chunks
from database import open_database
from read_files import read_epub_lesson, read_lines
from subjects import SUBJECTS


def download(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        #Add a suffix incase the file is still in the process of being downloaded
        unfinished = path.with_suffix(".part")
        with httpx.stream("GET", url, timeout=60, follow_redirects=True) as reply:
            reply.raise_for_status()
            with open(unfinished, "wb") as file:
                for piece in reply.iter_bytes():
                    file.write(piece)
        #The file has finished download and now we use the original path name
        unfinished.rename(path)
    return path

def save(database, subject_code, collection, title, url, path, make_chunks, exam_date=None):
    """Store one document and its chunks."""
    #Unique file identifier
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    saved = database.execute("SELECT file_hash FROM documents WHERE subject_code = ? AND url = ?", (subject_code, url)).fetchone()
    #If document already exists with the same path, then do nto change anything
    if saved == (file_hash,):
        return
    chunks = make_chunks()
    if not chunks:
        print(f"SKIPPED     {title}: no text found, probably a scan that needs OCR")
        return
    #Clear any existing entries for this document and insert the document and the chunks
    with database:
        database.execute("DELETE FROM documents WHERE subject_code = ? AND url = ?", (subject_code, url))
        document_id = database.execute(
            "INSERT INTO documents (subject_code, collection, language, title, exam_date, url, file_hash) VALUES (?, ?, 'en', ?, ?, ?, ?)",
            (subject_code, collection, title, exam_date, url, file_hash),
        ).lastrowid
        for chunk in chunks:
            database.execute(
                "INSERT INTO chunks (document_id, lesson, page, question_number, marks, text, answer) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (document_id, *(chunk.get(key) for key in ("lesson", "page", "question_number", "marks", "text", "answer"))),
            )
    print(f"{collection:10}  {title}: {len(chunks)} chunks")


def sample_paper_questions(path):
    """Extract the questions, answers, and marks for the questions in a sample paper at the given path."""
    lines = read_lines(path)
    start = next(i for i, line in enumerate(lines) if line["text"] == "Section A")
    scheme = next(i for i, line in enumerate(lines) if line["text"] == "Marking Scheme")
    questions = numbered_questions(lines[start + 1:scheme], dot_required=False)
    answers = numbered_questions(lines[scheme + 1:], dot_required=False)
    for question, answer in zip(questions, answers, strict=True):
        question["answer"] = answer["text"]
        question["marks"] = answer["marks"]
    return questions


def ingest(code):
    """ Actual main function which downloads textbooks, papers, and questions for a NIOS subject code and then populates the databases based on it. """
    subject = SUBJECTS[code]
    folder = Path("data") / code
    database = open_database()
    with database:
        database.execute("INSERT OR IGNORE INTO subjects VALUES (?, ?, ?)", (code, subject["name"], subject["class"]))

    for lesson, url in subject["textbook"].items():
        title = subject["lessons"][lesson - 1]
        path = download(url, folder / "textbook" / f"lesson_{lesson:02d}{Path(url).suffix}")
        lines = read_lines(path) if path.suffix == ".pdf" else read_epub_lesson(path, lesson)
        passages, exercises = textbook_chunks(lines, lesson, title)
        save(database, code, "textbook", f"Lesson {lesson}: {title}", url, path, lambda: passages)
        save(database, code, "practice", f"Lesson {lesson} exercises", url + "#exercises", path, lambda: exercises)

    for lesson, url in subject["worksheets"].items():
        path = download(url, folder / "worksheets" / f"lesson_{lesson:02d}.pdf")
        make_chunks = lambda: [question | {"lesson": lesson} for question in numbered_questions(read_lines(path))]
        save(database, code, "practice", f"Lesson {lesson} worksheet", url, path, make_chunks)

    url = subject["sample_paper"]
    path = download(url, folder / "sample_paper.pdf")
    save(database, code, "practice", "Sample question paper", url, path, lambda: sample_paper_questions(path))

    for exam_date, url in subject["papers"].items():
        archive = download(url, Path("data") / f"class_{subject['class']}_papers" / f"{exam_date}.rar")
        names = subprocess.run(["tar", "-tf", archive], capture_output=True, text=True, check=True).stdout.splitlines()
        name = next(name for name in names if re.search(rf"(^|\D){code}\D[^/]*\.pdf$", name, re.I))
        path = folder / "papers" / f"{exam_date}.pdf"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(subprocess.run(["tar", "-xOf", archive, name], capture_output=True, check=True).stdout)
        save(database, code, "past_paper", f"{exam_date} exam", url, path, lambda: paper_questions(read_lines(path)), exam_date)


if __name__ == "__main__":
    ingest(sys.argv[1])
