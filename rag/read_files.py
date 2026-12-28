""" The pdfs are made of sets of texts called spans. Each span has info on the font, size, and position, along with the text.
Use this code to read all the English spans in the pdf"""

import html
import io
import re
import zipfile
import pymupdf


pymupdf.TOOLS.mupdf_display_errors(False)
NOT_TEXT = re.compile(r"[\s_.]*(\(\w+\))?[\s_.]*|o( o)*")  # an empty answer line, a lone "(ii)", or a degree sign on its own
HINDI_FONTS = ("SHREE-DEV", "Chanakya", "Surekh", "Mangal", "Kruti", "Devanagari")


def is_hindi(span):
    """Remove Hindi spans"""
    return any(font in span["font"] for font in HINDI_FONTS) or ("Courier" in span["font"] and span["size"] > 13)


def read_lines(path, first_page=1):
    """Every printed line of a PDF, top to bottom, without Hindi.

    Each line is a dict: page, size, bold, text, x (left edge), marks (a number alone at the right edge, or None).
    """
    lines = []
    for page in pymupdf.open(path):
        spans = [
            span
            for block in page.get_text("dict", clip=pymupdf.INFINITE_RECT())["blocks"]  #some text runs past the page edge
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip() not in ("", "Notes")  #"Notes" is printed in every margin
        ]
        spans.sort(key=lambda span: (span["origin"][1], span["bbox"][0]))

        #Spans at nearly the same height are actually one printed line
        rows = []
        for span in spans:
            if rows and abs(span["origin"][1] - rows[-1][0]["origin"][1]) < 4:
                rows[-1].append(span)
            else:
                rows.append([span])

        #Get all the English lines from the pdf along with the page number, position, and other info
        for row in rows:
            row.sort(key=lambda span: span["bbox"][0])
            english = [span for span in row if not is_hindi(span)]
            if len(english) < len(row) and not re.search("[A-Za-z]{2}", " ".join(span["text"] for span in english)):
                continue
            row = english
            marks = None
            last = row[-1]
            if len(row) > 1 and last["text"].strip().isdigit() and last["bbox"][0] > page.rect.width * 0.8:
                marks = int(last["text"])
                row = row[:-1]
            text = re.sub("_{3,}", "____", " ".join(" ".join(span["text"] for span in row).split()))
            if NOT_TEXT.fullmatch(text):
                continue
            lines.append({
                "page": page.number + first_page,
                "size": max(span["size"] for span in row),
                "bold": "Bold" in row[0]["font"],
                "x": row[0]["bbox"][0],
                "marks": marks,
                "text": text,
            })
    return lines


def read_epub_lesson(path, lesson):
    """OAn ePUB is a zip of web pages. Extract lines in the same way as read_lines from there."""
    outer = zipfile.ZipFile(path)
    book = zipfile.ZipFile(io.BytesIO(outer.read(outer.namelist()[0])))
    pages = "".join(book.read(name).decode("utf-8") for name in sorted(book.namelist()) if "html" in name)

    lines, inside = [], False
    for tag, content in re.findall(r"<(h2|h3|p|li|td)\b[^>]*(?<!/)>(.*?)</\1>", pages, re.S):
        text = " ".join(html.unescape(re.sub("<[^>]+>", "", content)).split())
        if tag == "h2" and re.match(r"\d", text):
            inside = re.match(r"\d+", text)[0] == str(lesson)
        elif inside and text and not NOT_TEXT.fullmatch(text):
            lines.append({"page": None, "size": 14 if tag == "h3" else 12, "bold": tag == "h3", "x": 0, "marks": None, "text": text})
    return lines
