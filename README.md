# NIOS Voice Tutor

A voice tutor and analyzer for NIOS subjects, starting with Class 10 Home Science (216) in English. Extendable to other education boards, subjects, and languages. 

Use this for discussing questions and ideas regarding the syllabus. 

The answers are based on the NIOS material. 

The next session continues from the last one. What you and the tutor say is saved as text in `data/conversation.json`, up to some number of questions. Audio is never saved. 

There is one memory for the whole computer, so delete it before someone else uses the tutor.

## Set up

Needs Python 3.12 and a Gemini API key.

```
python3.12 -m venv some_env
source some_env/bin/activate
pip install -r requirements.txt
```

Create a file called `.env` to store the key:

```
GEMINI_API_KEY=your key
MODEL=gemini-4-live
```

Download the material and build the embeddings for the material. Here it is done for Home Science, subject 216. 

```
python rag/ingest.py 216
python rag/embed.py
```

## Run

On a Mac, double-click `start.command`. It starts the tutor and opens the page. Or run it yourself:

```
python pipecat_bot/bot.py -t webrtc
```

Open http://localhost:7860/client. 
Stp everything using Ctrl + C

## Memory

To forget everything, disconnect and then delete the file:

```
rm data/conversation.json
```


## Update the material

Add new links, subjects, and languages to `rag/subjects.py`. The voice model may be multilingual but the NIOS content may be language-specific. 

Run `ingest.py` and then `embed.py` again. Downloaded files are kept in `data/`, so delete a file there to download it again.

A new subject is a new entry in `SUBJECTS` in `rag/subjects.py`. If its files have a different layout, `rag/chunking.py` may need changes too.

## Note

- Google's Gemini API is for users aged 18 and over. On the free tier, Google may use and review what is said.
- The material belongs to NIOS and is not part of this repository.
