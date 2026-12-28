""" Once we have all the English lines from a PDF, we break them into different chunks using a set of rules. """

import re

#Longest chunk in words. The embedding model can only read 512 tokens at a time, so this keeps every textbook chunk within that
MAX_WORDS = 220
#Identifying when a textbook chunk is to be labelled as an exercise, answer, or is a header and footer
EXERCISE = re.compile(r"INTEXT QUESTION|TERMINAL (EXERCISE|QUESTION)", re.I)
ANSWERS = re.compile(r"ANSWERS? TO .*INTEXT", re.I)
PAGE_FURNITURE = re.compile(r"MODULE\s*-\s*\d|^HOME SCIENCE( \d+)?$|^\d+( HOME SCIENCE)?$|^Notes$|^My Family & I$|^Home Science in Daily Life$")


def split_by_heading(lines):
    """Group a lesson's lines under their headings: [(heading, page, [text, ...]), ...]"""
    #Anything before the first heading goes into the introduction
    sections = [("Introduction", lines[0]["page"], [])]
    for line in lines:
        #Skip headers, footers, and the very large lesson title
        if PAGE_FURNITURE.search(line["text"]) or line["size"] > 20:
            continue
        #Bold and large text is a heading, so start a new section
        if line["bold"] and line["size"] >= 12.5:
            heading, page, text = sections[-1]
            #No text since the last heading means that the heading was printed over two lines, so join them
            if not text and heading != "Introduction":
                sections[-1] = (f"{heading} {line['text']}", page, text)
            else:
                sections.append((line["text"], line["page"], []))
        #Normal text belongs to the latest heading
        else:
            sections[-1][2].append((line["page"], line["text"]))
    #Remove the headings which have no text under them
    return [section for section in sections if section[2]]


def textbook_chunks(lines, lesson, title):
    """Split a lesson into passages, and its exercises into practice questions."""
    passages, exercises, answers = [], [], ""
    for heading, page, section in split_by_heading(lines):
        #Keep the answers aside for now, they are matched to their exercises at the end
        if ANSWERS.search(heading):
            answers += "\n" + "\n".join(text for _, text in section)
        #Exercises are saved as practice questions and not as textbook passages
        elif EXERCISE.search(heading):
            exercises.append({"lesson": lesson, "page": page, "question_number": heading,
                              "text": "\n".join(text for _, text in section)})
        else:
            #Everything else is a passage. Remember the page of each word, so that we know where each chunk starts
            words = [(page, word) for page, text in section for word in (text + "\n").split(" ")]
            for start in range(0, len(words), MAX_WORDS):
                #Take 40 extra words from the next chunk, so that a sentence at the cut is not lost
                part = words[start:start + MAX_WORDS + 40]
                #The words left are already in the previous chunk, so stop
                if start and len(words) - start <= 40:
                    break
                #Add the lesson and heading to the top of each chunk, so that it makes sense when read alone
                text = " ".join(word for _, word in part).strip()
                passages.append({"lesson": lesson, "page": part[0][0], "text": f"Lesson {lesson}: {title}\n{heading}\n{text}"})

    #Split the answers wherever there is a number like 2.1, which is the answer for INTEXT QUESTIONS 2.1
    pieces = re.split(r"\n(?:Intext questions? )?(\d+\.\d+)\.?(?=\s)", answers, flags=re.I)
    answer_of = {number: text.strip() for number, text in zip(pieces[1::2], pieces[2::2])}
    #Match each exercise to its answer using that number
    for exercise in exercises:
        number = re.search(r"\d+\.\d+", exercise["question_number"])
        exercise["answer"] = answer_of.get(number[0]) if number else None
    return passages, exercises


def numbered_questions(lines, dot_required=True):
    """Split lines into questions numbered 1, 2, 3 and so on. Returns [{question_number, marks, page, text}, ...]"""
    questions = []
    for line in lines:
        #Marks are sometimes a part of the text, like "[2]" in April 2026 or "disease?1" in April 2025, so take them out
        marks_in_text = re.search(r"\s*\[(\d)\]$|(?<=\?)(\d)$", line["text"])
        if marks_in_text:
            line = line | {"marks": int(marks_in_text[1] or marks_in_text[2]), "text": line["text"][:marks_in_text.start()]}
        #A new question must have the next number in order and be near the left edge, so "2 eggs" inside a question is not counted
        found = re.match(r"(\d{1,2})(\.)?\s*(.*)", line["text"])
        is_next = found and int(found[1]) == len(questions) + 1 and line["x"] < 112
        if is_next and (found[2] or line["marks"] or not dot_required):
            questions.append({"question_number": found[1], "marks": line["marks"], "page": line["page"], "text": [found[3]]})
        #Otherwise the line is a part of the current question. Repeated lines are skipped
        elif questions and line["text"] not in questions[-1]["text"]:
            questions[-1]["text"].append(line["text"])
            questions[-1]["marks"] = questions[-1]["marks"] or line["marks"]
    #Join the lines of each question into one text
    for question in questions:
        question["text"] = "\n".join(question["text"]).strip()
    return questions


def paper_questions(lines):
    """Questions from every set (A, B, C) in a past paper. A question repeated in another set is kept once."""
    #Identifying the footer of each page, such as the paper code
    footer = re.compile(r"\d+\s*/\s*(OS|SS|S|MAY)\s*/|Contd|P\.T\.O", re.I)
    sets, current = [], None
    for line in lines:
        #Every set starts again from Section A
        if re.fullmatch(r"SECTION\s*[-–—]?\s*A\W*", line["text"], re.I):
            current = []
            sets.append(current)
        #This is the cover page of the next set, so stop until its Section A
        elif line["text"].startswith("This Question Paper consists of"):
            current = None
        elif current is not None and not footer.search(line["text"]) and not re.match(r"SECTION\s*[-–—]?\s*B", line["text"], re.I):
            current.append(line)
    #Compare the questions using only their letters and numbers, so that the same question from another set is saved once
    kept = {}
    for set_letter, set_lines in zip("ABCDEF", sets):
        for question in numbered_questions(set_lines):
            question["question_number"] = f"Set {set_letter} Q{question['question_number']}"
            kept.setdefault(re.sub(r"\W+", "", question["text"].lower()), question)
    return list(kept.values())
