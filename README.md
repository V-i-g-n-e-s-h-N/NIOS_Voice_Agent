# NIOS Voice Tutor

A voice tutor for NIOS Class 10 Home Science (216), in English. You ask a question aloud, it searches the NIOS material, and it answers aloud with the lesson number.

It uses Gemini Live for the voice, Pipecat to connect the browser and the model, and SQLite with a small local embedding model for the search.

## Set up

Needs Python 3.12 and a [Gemini API key](https://aistudio.google.com/apikey).

```
python3.12 -m venv nios_gemini
source nios_gemini/bin/activate
pip install -r requirements.txt
```

Create a file called `.env`:

```
GEMINI_API_KEY=your key
MODEL=gemini-4-live
```

Download the material and build the search index:

```
python rag/ingest.py 216
python rag/embed.py
```

## Run

On a Mac, double-click `start.command`. It starts the tutor and opens the page. Or run it yourself:

```
python pipecat_bot/bot.py -t webrtc
```

Open http://localhost:7860/client and press Connect. Press Disconnect to stop the microphone. Ctrl+C in the terminal stops everything immediately.

## Memory

The next session continues from the last one. What you and the tutor say is saved as text in `data/conversation.json`, up to about 300 questions. Audio is never saved. The saved text is sent to Gemini at the start of each session.

To forget everything, disconnect and then delete the file:

```
rm data/conversation.json
```

There is one memory for the whole computer, so delete it before someone else uses the tutor.

## Search

The textbook, past papers and practice questions are searched separately. Each search takes the best 30 chunks by meaning and the best 30 by keywords, combines them, and gives the best 10 to Gemini.

`python rag/evaluate.py 216` measures the search. Run it after changing `search.py` or `chunking.py`.

## Update the material

Run `ingest.py` and then `embed.py` again. New links go in `rag/subjects.py`. Downloaded files are kept in `data/`, so delete a file there to download it again.

A new subject is a new entry in `SUBJECTS` in `rag/subjects.py`. If its files have a different layout, `rag/chunking.py` may need changes too.

## Limits

- The October 2024 paper is a scan, so it is not included.
- Google's Gemini API is for users aged 18 and over. On the free tier, Google may use and review what is said.
- The material belongs to NIOS and is not part of this repository.
